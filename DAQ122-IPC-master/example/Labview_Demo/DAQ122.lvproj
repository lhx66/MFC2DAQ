<?xml version='1.0' encoding='UTF-8'?>
<Project Type="Project" LVVersion="17008000">
	<Item Name="我的电脑" Type="My Computer">
		<Property Name="NI.SortType" Type="Int">3</Property>
		<Property Name="server.app.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="server.control.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="server.tcp.enabled" Type="Bool">false</Property>
		<Property Name="server.tcp.port" Type="Int">0</Property>
		<Property Name="server.tcp.serviceName" Type="Str">我的电脑/VI服务器</Property>
		<Property Name="server.tcp.serviceName.default" Type="Str">我的电脑/VI服务器</Property>
		<Property Name="server.vi.callsEnabled" Type="Bool">true</Property>
		<Property Name="server.vi.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="specify.custom.address" Type="Bool">false</Property>
		<Item Name="Main.vi" Type="VI" URL="../Main.vi"/>
		<Item Name="DAQ122_New.vi" Type="VI" URL="../DAQ122_New.vi"/>
		<Item Name="DAQ122_InitializeDevice.vi" Type="VI" URL="../DAQ122_InitializeDevice.vi"/>
		<Item Name="DAQ122_ConnectedDevice.vi" Type="VI" URL="../DAQ122_ConnectedDevice.vi"/>
		<Item Name="DAQ122_ConfigureSamplingParameters.vi" Type="VI" URL="../DAQ122_ConfigureSamplingParameters.vi"/>
		<Item Name="DAQ122_ConfigADCChannel.vi" Type="VI" URL="../DAQ122_ConfigADCChannel.vi"/>
		<Item Name="DAQ122_StartCollection.vi" Type="VI" URL="../DAQ122_StartCollection.vi"/>
		<Item Name="DAQ122_StopCollection.vi" Type="VI" URL="../DAQ122_StopCollection.vi"/>
		<Item Name="DAQ122_TryReadData.vi" Type="VI" URL="../DAQ122_TryReadData.vi"/>
		<Item Name="DAQ122_Delete.vi" Type="VI" URL="../DAQ122_Delete.vi"/>
		<Item Name="依赖关系" Type="Dependencies">
			<Item Name="vi.lib" Type="Folder">
				<Item Name="Application Directory.vi" Type="VI" URL="/&lt;vilib&gt;/Utility/file.llb/Application Directory.vi"/>
				<Item Name="NI_FileType.lvlib" Type="Library" URL="/&lt;vilib&gt;/Utility/lvfile.llb/NI_FileType.lvlib"/>
				<Item Name="Error Cluster From Error Code.vi" Type="VI" URL="/&lt;vilib&gt;/Utility/error.llb/Error Cluster From Error Code.vi"/>
				<Item Name="NI_AALBase.lvlib" Type="Library" URL="/&lt;vilib&gt;/Analysis/NI_AALBase.lvlib"/>
			</Item>
			<Item Name="lvanlys.dll" Type="Document" URL="/&lt;resource&gt;/lvanlys.dll"/>
		</Item>
		<Item Name="程序生成规范" Type="Build"/>
	</Item>
</Project>
